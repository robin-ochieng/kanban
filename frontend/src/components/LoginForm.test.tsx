import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { LoginForm } from "@/components/LoginForm";

vi.mock("@/lib/api", () => ({
  login: vi.fn(),
}));

import { login } from "@/lib/api";
const mockedLogin = vi.mocked(login);

describe("LoginForm", () => {
  beforeEach(() => {
    mockedLogin.mockReset();
  });

  it("renders username and password inputs", () => {
    render(<LoginForm onSuccess={() => {}} />);
    expect(screen.getByLabelText(/username/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/password/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
  });

  it("calls onSuccess with username when login succeeds", async () => {
    mockedLogin.mockResolvedValue({ username: "user" });
    const onSuccess = vi.fn();

    render(<LoginForm onSuccess={onSuccess} />);
    await userEvent.type(screen.getByLabelText(/username/i), "user");
    await userEvent.type(screen.getByLabelText(/password/i), "password");
    await userEvent.click(screen.getByRole("button", { name: /sign in/i }));

    expect(mockedLogin).toHaveBeenCalledWith("user", "password");
    expect(onSuccess).toHaveBeenCalledWith("user");
  });

  it("shows the error message when login fails", async () => {
    mockedLogin.mockRejectedValue(new Error("Invalid username or password"));

    render(<LoginForm onSuccess={() => {}} />);
    await userEvent.type(screen.getByLabelText(/username/i), "user");
    await userEvent.type(screen.getByLabelText(/password/i), "wrong");
    await userEvent.click(screen.getByRole("button", { name: /sign in/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /invalid username or password/i,
    );
  });
});
